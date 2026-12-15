select trace,candidate,vacancy,started,applied,shortlisted,qualified,sent,interview,offered,accepted
from {{ source('jth','traces') }}
